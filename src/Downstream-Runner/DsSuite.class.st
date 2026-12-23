"
I run my tests in the order of their names. Pharo shuffles a suite, so a test that depends on an earlier one would pass in one image and fail in the other for no reason of the change.

```smalltalk
(DsSuite new addTests: MyTest buildSuite tests; yourself) run
```
"
Class {
	#name : 'DsSuite',
	#superclass : 'TestSuite',
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'accessing' }
DsSuite >> shuffledTests [

	^ self tests sorted: [ :a :b | a printString < b printString ]
]
