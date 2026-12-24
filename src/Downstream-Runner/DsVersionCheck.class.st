"
I am a condition in the code of a project that asks for the version of Pharo, such as `SystemVersion current major < 14 ifTrue: [ … ]`. I say which of its branches this image runs. What a branch for another version of Pharo names is no use of it.

I evaluate the condition, but only when it is made of globals, literals and messages. When I cannot, I say of no branch that it runs.

```smalltalk
| source |
source := 'SystemVersion current major < 9 ifTrue: [ self old ]'.
(DsVersionCheck on: (OCParser parseExpression: source) source: source) runs: 1
```
"
Class {
	#name : 'DsVersionCheck',
	#superclass : 'Object',
	#instVars : [
		'node',
		'source'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'testing' }
DsVersionCheck class >> includes: aNode [
	"Whether the node is a condition that asks for the version of Pharo."

	^ aNode isMessage and: [
			  (#( #ifTrue: #ifFalse: #ifTrue:ifFalse: #ifFalse:ifTrue: #and: #or: ) includes: aNode selector) and: [
				  (self nodesOf: aNode receiver) anySatisfy: [ :each | self isAboutVersion: each ] ] ]
]

{ #category : 'testing' }
DsVersionCheck class >> isAboutVersion: aNode [

	aNode isVariable ifTrue: [ ^ aNode name asString = 'SystemVersion' ].
	^ aNode isMessage and: [ #( #version #lastUpdateString ) includes: aNode selector ]
]

{ #category : 'testing' }
DsVersionCheck class >> nodesOf: aNode [
	"The node and all that is in it."

	^ aNode allChildren copyWith: aNode
]

{ #category : 'instance creation' }
DsVersionCheck class >> on: aNode source: aString [

	^ self new
		  node: aNode;
		  source: aString;
		  yourself
]

{ #category : 'testing' }
DsVersionCheck >> canEvaluate [

	^ (self class nodesOf: node receiver) allSatisfy: [ :each | each isVariable not or: [ each variable isGlobalVariable ] ]
]

{ #category : 'testing' }
DsVersionCheck >> endsMethod [
	"Whether nothing after me runs, because the branch that runs answers something."

	^ (1 to: node arguments size) anySatisfy: [ :index |
			  | branch |
			  branch := node arguments at: index.
			  (self runs: index) and: [
				  branch isBlock and: [ branch body statements isNotEmpty and: [ branch body statements last isReturn ] ] ] ]
]

{ #category : 'accessing' }
DsVersionCheck >> node: aNode [

	node := aNode
]

{ #category : 'testing' }
DsVersionCheck >> runs: anInteger [
	"Whether this image runs the argument at this index."

	| keyword |
	keyword := (node selector substrings: ':') at: anInteger.
	^ self value = (#( 'ifTrue' 'and' ) includes: keyword)
]

{ #category : 'accessing' }
DsVersionCheck >> source: aString [

	source := aString
]

{ #category : 'evaluating' }
DsVersionCheck >> value [
	"Answer nil when it cannot be told."

	self canEvaluate ifFalse: [ ^ nil ].
	^ [ self class compiler evaluate: (source copyFrom: node receiver start to: node receiver stop) ]
		  on: Error , Deprecation
		  do: [ :ex | ex isResumable ifTrue: [ ex resume ] ]
]
