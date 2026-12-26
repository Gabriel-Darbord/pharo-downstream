"
I am a condition in the code of a project that asks for the version of Pharo, such as `SystemVersion current major < 14 ifTrue: [ … ]`. I say which of its branches this image does not run. What a branch for another version of Pharo names is no use of it.

Only a comparison of the version itself counts. A condition about something that was made with the version, such as a file with its number in the name, is no check of the version.

I run nothing of the project. I send only messages that I know, to the version and to literals, and none of them has an effect. A local variable stands for what it is assigned, when that happens once. When the version is compared with something else, I leave no branch out, and I am unsure.

```smalltalk
| tree receivers |
tree := (OCParser parseMethod: 'old SystemVersion current major < 9 ifTrue: [ self older ]') doSemanticAnalysis.
receivers := DsReceivers onTree: tree slots: DsSlots new.
(DsVersionCheck on: tree statements first receivers: receivers) leavesOut: 1
```

"
Class {
	#name : 'DsVersionCheck',
	#superclass : 'Object',
	#instVars : [
		'node',
		'receivers',
		'followed',
		'judgement'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsVersionCheck class >> on: aNode receivers: aDsReceivers [

	^ self new
		  node: aNode;
		  receivers: aDsReceivers;
		  yourself
]

{ #category : 'evaluating' }
DsVersionCheck >> comparisonOf: aNode [
	"Answer what a comparison of the version answers in this image, or #unsure."

	| answer |
	(self isKnown: aNode) ifFalse: [ ^ #unsure ].
	answer := [ self evaluate: aNode ]
		          on: Error , Deprecation
		          do: [ :ex | ex isResumable ifTrue: [ ex resume ] ].
	^ (#( true false ) includes: answer)
		  ifTrue: [ answer ]
		  ifFalse: [ #unsure ]
]

{ #category : 'accessing' }
DsVersionCheck >> comparisons [
	"The messages that compare two things, or calculate with them. The version can be on both sides. None of them has an effect."

	^ #( #< #> #'<=' #'>=' #= #'~=' #'==' #'~~' #+ #- #* #'//' #'\\' #between:and: #max: #min: #includes: #includesSubstring:
	     #beginsWith: #endsWith: )
]

{ #category : 'testing' }
DsVersionCheck >> endsMethod [
	"Whether nothing after me runs, because the branch that runs answers something."

	self isUnsure ifTrue: [ ^ false ].
	^ (1 to: node arguments size) anySatisfy: [ :index |
			  | branch |
			  branch := node arguments at: index.
			  (self leavesOut: index) not and: [
				  branch isBlock and: [ branch body statements isNotEmpty and: [ branch body statements last isReturn ] ] ] ]
]

{ #category : 'evaluating' }
DsVersionCheck >> evaluate: aNode [
	"The value of a node that is known. This sends only messages without an effect."

	aNode isMessage ifTrue: [
			^ (self evaluate: aNode receiver)
				  perform: aNode selector
				  withArguments: (aNode arguments collect: [ :each | self evaluate: each ] as: Array) ].
	aNode isDynamicArray ifTrue: [ ^ aNode statements collect: [ :each | self evaluate: each ] as: Array ].
	aNode isLiteralNode ifTrue: [ ^ aNode value ].
	^ self valueOf: aNode do: [ :value | self evaluate: value ] ifNone: [ aNode variable value ]
]

{ #category : 'accessing' }
DsVersionCheck >> harmless [
	"The messages that compare a version, or take a part of it. None of them has an effect."

	^ #( #< #> #'<=' #'>=' #= #'~=' #'==' #'~~' #between:and: #max: #min: #+ #- #* #'//' #'\\' #includes: #includesSubstring:
	     #beginsWith: #endsWith: #first #last #first: #last: #second #third #at: #allButFirst #allButFirst: #copyFrom:to:
	     #copyUpTo: #copyAfter: #substrings #substrings: #findTokens: #asInteger #asNumber #asString #asSymbol #asLowercase
	     #asUppercase #current #image #version #lastUpdateString #major #minor #patch #build #suffix #type #date #commitHash
	     #commitHashShort #highestUpdate #hasValidBuildNumber #dottedMajorMinor #dottedMajorMinorPatch #majorMinorVersion
	     #shortVersionString #imageVersionString #versionWithoutPatch )
]

{ #category : 'initialization' }
DsVersionCheck >> initialize [

	super initialize.
	followed := IdentitySet new
]

{ #category : 'testing' }
DsVersionCheck >> isAboutVersion: aNode [
	"Whether the node is the version of Pharo, a part of it, or a comparison of it."

	aNode isVariable ifTrue: [
		^ aNode name asString = 'SystemVersion' or: [ self valueOf: aNode do: [ :value | self isAboutVersion: value ] ifNone: [ false ] ] ].
	aNode isMessage ifFalse: [ ^ false ].
	((self isVersionOfSystem: aNode) or: [ (self isHarmless: aNode selector) and: [ self isAboutVersion: aNode receiver ] ]) ifTrue: [
		^ true ].
	^ (self comparisons includes: aNode selector) and: [ aNode arguments anySatisfy: [ :each | self isAboutVersion: each ] ]
]

{ #category : 'testing' }
DsVersionCheck >> isHarmless: aSelector [

	^ (self comparisons includes: aSelector) or: [ self parts includes: aSelector ]
]

{ #category : 'testing' }
DsVersionCheck >> isKnown: aNode [
	"Whether the node is made only of the version, literals, and messages without an effect."

	aNode isLiteralNode ifTrue: [ ^ true ].
	aNode isDynamicArray ifTrue: [ ^ aNode statements allSatisfy: [ :each | self isKnown: each ] ].
	aNode isVariable ifTrue: [ ^ self isKnownVariable: aNode ].
	^ aNode isMessage and: [
			  (self isHarmless: aNode selector) and: [
				  (self isKnown: aNode receiver) and: [ aNode arguments allSatisfy: [ :each | self isKnown: each ] ] ] ]
]

{ #category : 'testing' }
DsVersionCheck >> isKnownVariable: aNode [

	(aNode variable isGlobalVariable and: [ #( 'SystemVersion' 'Smalltalk' 'SmalltalkImage' ) includes: aNode name asString ])
		ifTrue: [ ^ true ].
	^ self valueOf: aNode do: [ :value | self isKnown: value ] ifNone: [ false ]
]

{ #category : 'testing' }
DsVersionCheck >> isSystem: aNode [
	"Whether the node is the image: `Smalltalk`, `Smalltalk image` or `SmalltalkImage current`."

	aNode isMessage ifTrue: [ ^ (#( #image #current ) includes: aNode selector) and: [ self isSystem: aNode receiver ] ].
	^ aNode isVariable and: [ #( 'Smalltalk' 'SmalltalkImage' ) includes: aNode name asString ]
]

{ #category : 'testing' }
DsVersionCheck >> isUnsure [
	"Whether nothing says which branch this image runs."

	^ self judgement = #unsure
]

{ #category : 'testing' }
DsVersionCheck >> isVersionCheck [
	"Whether my node is a condition, and the version of Pharo decides it."

	^ node isMessage and: [
		  (#( #ifTrue: #ifFalse: #ifTrue:ifFalse: #ifFalse:ifTrue: #and: #or: ) includes: node selector) and: [
			  self judgement ~= #other ] ]
]

{ #category : 'testing' }
DsVersionCheck >> isVersionOfSystem: aNode [
	"Many things have a version. Only the one of the system counts."

	^ (#( #version #lastUpdateString ) includes: aNode selector) and: [ self isSystem: aNode receiver ]
]

{ #category : 'evaluating' }
DsVersionCheck >> judge: aNode [
	"Answer true or false when the version decides the condition, #unsure when the version is compared with something that only the running program knows, and #other when the condition is about something else."

	aNode isVariable ifTrue: [ ^ self valueOf: aNode do: [ :value | self judge: value ] ifNone: [ #other ] ].
	aNode isAssignment ifTrue: [ ^ self judge: aNode value ].
	aNode isBlock ifTrue: [
			^ aNode body statements size = 1
				  ifTrue: [ self judge: aNode body statements first ]
				  ifFalse: [ #other ] ].
	^ aNode isMessage
		  ifTrue: [ self judgeMessage: aNode ]
		  ifFalse: [ #other ]
]

{ #category : 'evaluating' }
DsVersionCheck >> judgeMessage: aNode [

	aNode selector = #not ifTrue: [ ^ self opposite: (self judge: aNode receiver) ].
	(#( #and: #& ) includes: aNode selector) ifTrue: [ ^ self judgeParts: aNode decidedBy: false ].
	(#( #or: #| ) includes: aNode selector) ifTrue: [ ^ self judgeParts: aNode decidedBy: true ].
	(self isAboutVersion: aNode) ifFalse: [ ^ #other ].
	^ self comparisonOf: aNode
]

{ #category : 'evaluating' }
DsVersionCheck >> judgeParts: aNode decidedBy: aBoolean [
	"The parts of `and:` or `or:`. One part can decide for both: false does for `and:`, and true for `or:`. When none does, the part that is not about the version decides, unless the other one is unsure."

	| parts |
	parts := {
		         (self judge: aNode receiver).
		         (self judge: aNode arguments first) }.
	^ {
		  aBoolean.
		  #unsure.
		  #other } detect: [ :each | parts includes: each ] ifNone: [ aBoolean not ]
]

{ #category : 'evaluating' }
DsVersionCheck >> judgement [

	^ judgement ifNil: [ judgement := self judge: node receiver ]
]

{ #category : 'testing' }
DsVersionCheck >> leavesOut: anInteger [
	"Whether this image surely does not run the argument at this index."

	| keyword |
	self isUnsure ifTrue: [ ^ false ].
	keyword := (node selector substrings: ':') at: anInteger.
	^ self judgement ~= (#( 'ifTrue' 'and' ) includes: keyword)
]

{ #category : 'accessing' }
DsVersionCheck >> node: aNode [

	node := aNode
]

{ #category : 'evaluating' }
DsVersionCheck >> opposite: anAnswer [

	^ (#( true false ) includes: anAnswer)
		  ifTrue: [ anAnswer not ]
		  ifFalse: [ anAnswer ]
]

{ #category : 'accessing' }
DsVersionCheck >> parts [
	"The messages that answer the version, or a part of it. None of them has an effect."

	^ #( #current #image #version #lastUpdateString #major #minor #patch #build #suffix #type #date #commitHash #commitHashShort
	     #highestUpdate #hasValidBuildNumber #dottedMajorMinor #dottedMajorMinorPatch #majorMinorVersion #shortVersionString
	     #imageVersionString #versionWithoutPatch #first #last #first: #last: #second #third #at: #allButFirst #allButFirst:
	     #copyFrom:to: #copyUpTo: #copyAfter: #substrings #substrings: #findTokens: #asInteger #asNumber #asString #asSymbol
	     #asLowercase #asUppercase )
]

{ #category : 'accessing' }
DsVersionCheck >> receivers: aDsReceivers [

	receivers := aDsReceivers
]

{ #category : 'evaluating' }
DsVersionCheck >> valueOf: aNode do: aBlock ifNone: anotherBlock [
	"Give the block what a local variable is assigned. A variable can be made of itself, so each one is followed once."

	| value |
	value := receivers onlyValueOf: aNode.
	(value isNil or: [ followed includes: value ]) ifTrue: [ ^ anotherBlock value ].
	followed add: value.
	^ [ aBlock value: value ] ensure: [ followed remove: value ]
]
