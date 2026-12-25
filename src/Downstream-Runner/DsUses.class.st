"
I write down what one method uses: the messages it sends and what is known about their receivers, the classes and variables it names, its symbols and its pragmas, each with its line. I do not say whether any of it is gone: the program that compares two images does.

I leave out what the method uses only with care: a message that it sends after a `respondsTo:`, a class that it asks for with an `ifAbsent:`, a branch for another version of Pharo.

```smalltalk
(DsUses of: Object >> #printString slots: DsSlots new) uses
```
"
Class {
	#name : 'DsUses',
	#superclass : 'Object',
	#instVars : [
		'receivers',
		'lines',
		'source',
		'asked',
		'described',
		'seen',
		'uses',
		'checks',
		'unsure'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsUses class >> of: aCompiledMethod slots: aDsSlots [

	^ self ofTree: aCompiledMethod ast source: aCompiledMethod sourceCode slots: aDsSlots
]

{ #category : 'instance creation' }
DsUses class >> ofTree: aMethodNode source: aString slots: aDsSlots [

	^ self new
		  source: aString;
		  receivers: (DsReceivers onTree: aMethodNode slots: aDsSlots);
		  yourself
]

{ #category : 'adding' }
DsUses >> add: associations at: aPosition [

	| use |
	use := OrderedDictionary newFrom: associations.
	use at: 'line' put: (lines count: [ :start | start <= aPosition ]).
	unsure ifTrue: [ use at: 'unsure' put: true ].
	(seen includes: use associations) ifTrue: [ ^ self ].
	seen add: use associations.
	uses add: use
]

{ #category : 'adding' }
DsUses >> addLiteral: aNode [
	"A symbol can be the name of a message. What it is given to says whether it is."

	| user |
	aNode value isSymbol ifFalse: [ ^ self ].
	(self isAskedFor: aNode value) ifTrue: [ ^ self ].
	user := aNode parent.
	[ user isNil or: [ user isMessage or: [ user isPragma ] ] ] whileFalse: [ user := user parent ].
	self
		add: {
				('use' -> 'symbol').
				('symbol' -> aNode value asString).
				('to' -> (user ifNil: [ '' ] ifNotNil: [
						  user isPragma
							  ifTrue: [ 'pragma' ]
							  ifFalse: [ user selector asString ] ])) }
		at: aNode start
]

{ #category : 'adding' }
DsUses >> addMessage: aNode [

	self send: aNode selector of: aNode.
	((aNode selector beginsWith: 'perform:') and: [ self isSymbol: aNode arguments first ]) ifTrue: [
		self send: aNode arguments first value of: aNode ].
	(self nameAskedBy: aNode) ifNotNil: [ :name | self addName: name at: aNode start ]
]

{ #category : 'adding' }
DsUses >> addName: aString at: aPosition [

	(self isAskedFor: aString) ifTrue: [ ^ self ].
	self
		add: {
				('use' -> 'name').
				('name' -> aString asString) }
		at: aPosition
]

{ #category : 'adding' }
DsUses >> addNode: aNode [

	aNode isMessage ifTrue: [ ^ self addMessage: aNode ].
	aNode isVariable ifTrue: [ ^ self addVariable: aNode ].
	aNode isPragma ifTrue: [
			^ self
				  add: {
						  ('use' -> 'pragma').
						  ('selector' -> aNode selector asString) }
				  at: aNode start ].
	aNode isLiteralNode ifTrue: [ self addLiteral: aNode ]
]

{ #category : 'adding' }
DsUses >> addVariable: aNode [

	| variable |
	variable := aNode variable.
	(variable isGlobalVariable or: [ variable isUndeclaredVariable ]) ifTrue: [ ^ self addName: aNode name at: aNode start ].
	(variable isClassVariable or: [ variable isInstanceVariable ]) ifFalse: [ ^ self ].
	self
		add: {
				('use' -> 'variable').
				('name' -> aNode name asString).
				('class' -> variable definingClass name asString) }
		at: aNode start
]

{ #category : 'accessing' }
DsUses >> asked [
	"The names that the method asks for with care."

	^ asked ifNil: [
			  asked := Set new.
			  receivers ast allChildren do: [ :each |
					  (self asksForName: each) ifTrue: [
							  | name |
							  name := each arguments first.
							  (name isLiteralNode and: [ name value isString ]) ifTrue: [ asked add: name value asString ] ] ].
			  asked ]
]

{ #category : 'testing' }
DsUses >> asksForName: aNode [
	"Whether a message only asks if something is there. The method then has an answer for when it is not. The key of a plain dictionary is no such name."

	| first |
	aNode isMessage ifFalse: [ ^ false ].
	(#( #respondsTo: #canUnderstand: #includesSelector: #includesLocalSelector: #lookupSelector: #hasClassNamed: #includesClassNamed: )
		 includes: aNode selector) ifTrue: [ ^ true ].
	(#( #classNamed: #classOrTraitNamed: ) includes: aNode selector) ifTrue: [ ^ (self isSentAMessage: aNode) not ].
	aNode selector = #includesKey: ifTrue: [ ^ self isEnvironment: aNode receiver ].
	((aNode selector includesSubstring: 'ifAbsent:') or: [ aNode selector includesSubstring: 'ifPresent:' ]) ifFalse: [ ^ false ].
	first := aNode selector copyUpTo: $:.
	^ (first endsWith: 'Named') or: [ first = 'compiledMethodAt' or: [ self isEnvironment: aNode receiver ] ]
]

{ #category : 'describing' }
DsUses >> described [
	"The receivers. A message has the index of its own."

	self uses.
	^ described asArray
]

{ #category : 'testing' }
DsUses >> expectsNoAnswer: aNode [
	"Whether a message handles what is not understood in its receiver."

	^ aNode arguments anySatisfy: [ :each | each isVariable and: [ each name asString = 'MessageNotUnderstood' ] ]
]

{ #category : 'testing' }
DsUses >> is: aNode leftOutBy: aParent [

	| index |
	aParent isSequence ifTrue: [
			^ (aParent statements copyUpTo: aNode) anySatisfy: [ :each |
				  (self versionCheckOf: each) ifNil: [ false ] ifNotNil: [ :check | check endsMethod ] ] ].
	aParent isMessage ifFalse: [ ^ false ].
	index := aParent arguments identityIndexOf: aNode.
	index = 0 ifTrue: [ ^ aNode isBlock and: [ self expectsNoAnswer: aParent ] ].
	^ (self versionCheckOf: aParent) ifNil: [ false ] ifNotNil: [ :check | check leavesOut: index ]
]

{ #category : 'testing' }
DsUses >> isAskedFor: aString [

	^ self asked includes: aString asString
]

{ #category : 'testing' }
DsUses >> isEnvironment: aNode [
	"Whether the node is what holds all the classes and globals, such as `Smalltalk globals` or `self class environment`."

	aNode isVariable ifTrue: [ ^ aNode name asString = 'Smalltalk' ].
	aNode isMessage ifFalse: [ ^ false ].
	^ aNode selector = #environment or: [
		  (#( #globals #image ) includes: aNode selector) and: [ self isEnvironment: aNode receiver ] ]
]

{ #category : 'testing' }
DsUses >> isLeftOut: aNode [
	"Whether the node is in a branch that this image never runs, or expects not to be understood."

	| child parent |
	child := aNode.
	[ (parent := child parent) isNil ] whileFalse: [
			(self is: child leftOutBy: parent) ifTrue: [ ^ true ].
			child := parent ].
	^ false
]

{ #category : 'testing' }
DsUses >> isSentAMessage: aNode [
	"Whether the method goes on with an answer without a look at whether it is nil."

	| parent |
	parent := aNode parent.
	^ parent isNotNil and: [
		  parent isMessage and: [ parent receiver == aNode and: [ (parent selector asLowercase includesSubstring: 'nil') not ] ] ]
]

{ #category : 'testing' }
DsUses >> isSymbol: aNode [

	^ aNode isLiteralNode and: [ aNode value isSymbol ]
]

{ #category : 'testing' }
DsUses >> isUnsure: aNode [
	"Whether the node is in a branch for some versions of Pharo, and nothing says for which."

	| child parent |
	child := aNode.
	[ (parent := child parent) isNil ] whileFalse: [
			(parent isMessage and: [ (parent arguments identityIndexOf: child) > 0 ]) ifTrue: [
				(self versionCheckOf: parent) ifNotNil: [ :check | check isUnsure ifTrue: [ ^ true ] ] ].
			child := parent ].
	^ false
]

{ #category : 'adding' }
DsUses >> nameAskedBy: aNode [
	"The class or the global that a message finds by its name, such as `Smalltalk at: #Foo`."

	| argument |
	(aNode selector = #asClass and: [ self isSymbol: aNode receiver ]) ifTrue: [ ^ aNode receiver value ].
	(#( #at: #classNamed: #classOrTraitNamed: ) includes: aNode selector) ifFalse: [ ^ nil ].
	argument := aNode arguments first.
	(argument isLiteralNode and: [ argument value isString ]) ifFalse: [ ^ nil ].
	^ (self isEnvironment: aNode receiver) ifTrue: [ argument value ]
]

{ #category : 'accessing' }
DsUses >> receivers: aDsReceivers [

	receivers := aDsReceivers
]

{ #category : 'adding' }
DsUses >> send: aSelector of: aNode [
	"Two receivers can share a part of their description, and JSON has no way to say so. So a copy is written."

	| description |
	(self isAskedFor: aSelector) ifTrue: [ ^ self ].
	description := receivers describe: aNode receiver.
	(described includes: description) ifFalse: [ described add: description deepCopy ].
	self
		add: {
				('use' -> 'send').
				('selector' -> aSelector asString).
				('receiver' -> ((described indexOf: description) - 1)) }
		at: aNode keywordsIntervals first first
]

{ #category : 'accessing' }
DsUses >> source: aString [

	source := aString.
	lines := OrderedCollection new.
	aString lineIndicesDo: [ :start :end :endWithDelimiter | lines add: start ]
]

{ #category : 'accessing' }
DsUses >> uses [

	^ uses ifNil: [
			  uses := OrderedCollection new.
			  seen := Set new.
			  described := OrderedCollection new.
			  receivers ast allChildren do: [ :each |
					  (self isLeftOut: each) ifFalse: [
							  unsure := self isUnsure: each.
							  self addNode: each ] ].
			  uses ]
]

{ #category : 'accessing' }
DsUses >> versionCheckOf: aNode [
	"The node as a condition on the version of Pharo, or nil."

	checks ifNil: [ checks := IdentityDictionary new ].
	^ checks at: aNode ifAbsentPut: [
			  | check |
			  check := DsVersionCheck on: aNode source: source receivers: receivers.
			  check isVersionCheck ifTrue: [ check ] ]
]
